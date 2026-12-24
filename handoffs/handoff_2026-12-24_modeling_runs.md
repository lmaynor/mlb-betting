# Handoff -- 2026-12-24 -- Modeling run session: NFL fringe E1 (local), NBA blocks v3, NBA period lines v2, CBB props extension

Docs only on this branch (`docs/modeling-runs-2026-12-24`). All model work lives on its own research branch (listed below). Nothing is merged,
nothing is deployed, nothing was written to GCS, no real-money anything. Every model result is UNVALIDATED, shadow-grade research. No edge is
claimed anywhere in this file.

Timestamps are UTC unless stated. Status snapshot taken 2026-12-24 about 05:30Z. **Section 3 (E1) was still running when this was
written; see "How to finish this document" at the bottom.**

## 0. Where things stand (one table)

| Lane | Branch | Status at snapshot | Verified by me? |
|---|---|---|---|
| NFL fringe E1 walk-forward (MOD-04e) | none yet (research branch to be created from `origin/main` when results exist) | RUNNING locally, 2024 season, family 2 of 8 (`rec_yds`) at week 16 | Progress read from the log; no result yet |
| NBA period lines v2 (MOD-13 refit) | `research/mod-nba-per-v2` @ `a365c8fb` | DONE: PARTIAL, not better than v1 | Branch, file scope and report text checked; grading NOT re-run |
| NBA blocks v3 (MOD-29 refit) | `research/mod-nba-blk-v3` @ `06390742` | DONE: PARTIAL, unchanged from v1 and v2 (blend weight c* 0.11 vs 0.15 floor) | Branch, file scope and report verdict checked; grading NOT re-run |
| CBB props extension (assists, threes, steals, blocks) | `research/mod-cbb-props-extension` @ `fe5d7ca7` | DONE: assists KILL, threes KILL, steals and blocks PROBABILITY-ONLY PASS (price bar ungradeable) | Branch, file scope, report verdict table and Action Network prefixes checked; grading NOT re-run |
| Docs catch-up (CONTEXT.md sections 29-30 + handoff) | `docs/context-handoff-catchup-2026-12-23`, PR #509 | OPEN, unmerged; one red `test` check unrelated to the diff (section 7) | Checked |

## 1. How the session went

1. Fetched `origin/main` (`6cf8819d`) and reviewed the last 50 merges (Dec 8-23). Result, and the PR for it: see
   `handoffs/handoff_2026-12-23_recent_commits_review.md` and PR #509.
2. Asked what modeling work is open. Read the backlog (CONTEXT.md section 16, last dated 2026-11-02) and the MOD register in
   `beezy-ops/WORKSTREAMS.md` (rows MOD-01..MOD-31, statuses as of Dec 2-3).
3. Found that the banked NBA/CBB frames used by the MOD builds are NOT on this laptop (`~/workspace/mod04-backtests`, `~/workspace/beezy` are
   on the dev VM), but that the raw inputs are in GCS and the gcloud login works (section 2).
4. Ran the NFL fringe E1 walk-forward locally (section 3) and launched three subagents, one per remaining item, each in its own worktree
   and branch with a preregistration-first rule (sections 4-6).

## 2. Data access and environment (read-only)

- GCP: project `concrete-crow-445205-m4`, account on the local gcloud login, bucket `gs://concrete-crow-445205-m4-mlb-data`.
  Application-default credentials work for `mlb_core.storage` once `MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data` is exported.
- Used (all read-only; nothing was written to GCS by any lane):
  - NFL: `NFL/nflverse/*` (pbp, player_stats, injuries, snaps, PFR), `NFL/derived/*`, about 490 MB.
  - NFL props odds: `Odds/bettingpros_nfl/<market>/<YYYY-MM-DD>.parquet`, about 265 MB, 2021-09-01 to 2026-12-22.
  - NBA period-lines frames: `desktop-mirror/mod48-inputs/team_game.parquet`, `NBA/hoopr/pbp/play_by_play_2023..2027.parquet` (found by the
    period-lines agent; it rebuilt the T1 priors from these).
  - CBB: `Odds/actionnetwork_ncaab/*` and `Odds/bettingpros_ncaab/*` (found by the CBB agent).
- NOT available: the dev-VM banks under `~/workspace` (the MOD-04 backtest parquets, about 384 MB). `gs://.../MOD04/` holds only a 54 KB turnover
  probe. Anything that needs those banks must be rebuilt from raw inputs or marked BLOCKED.
- Python: only 3.14 is installed. The repo pins numpy 1.26.4 (no 3.14 wheels), so a venv with unpinned versions was built in the scratchpad:
  pandas 2.3.3 (kept below 3: the repo has pandas-3 groupby gotchas and the E1 code carries a pandas 2.2.3 missing-status fix), numpy 2.5.5,
  xgboost 3.5.0, scipy, scikit-learn, pyarrow, google-cloud-storage, pytest. The 11 `mod04e` unit tests pass in it. Details and commands:
  `docs/solutions/conventions/local-modeling-runs-python314-gcs.md`.

## 3. NFL fringe E1 walk-forward (MOD-04 cluster e) -- PENDING

**What it is.** The preregistered evaluation of the MOD-04e hierarchical game-script opportunity model (`nfl/mod04e/`) and the repo XGBoost
benchmark (`nfl/models/props.py`) against the BettingPros consensus, over seasons 2024 and 2025. Harness: `scripts/mod04e_walkforward.py`.
For each scored week it trains on the three prior seasons plus the weeks before it, and scores that week untouched.

**Why it matters.** The cluster (e) preregistration (in `beezy-ops/model-operationalization-log-2026-11-24.md`) sets the gate: walk-forward
log-loss beat over the market of at least +0.0050 with raw slope in [0.75, 1.33] and ECE <= 0.035 promotes receptions and anytime TD to gated
serving. If no family beats the market log-loss, NFL fringe is accepted as LEVEL-ONLY (c = 0.00) and NFL model building stops. Live forward
evidence (>= 200 cleanly matched rows per family at >= 98% match) is a separate, still-unmet condition. The record shows the Nov 25 runs
produced no verdict (empty log, relaunched); no result for E1 exists in the repo.

**Prerequisites already met (cited from the preregistration, not re-run here).** MOD-03 outcome matching 99.28% (>= 98% bar); BettingPros span
covers 2021 onward. The older Action Network NFL claim in BNK-11 was voided on Nov 16.

**How it was run here.**

```bash
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
PY=<scratchpad>/venv/bin/python
A="--progress --feat-cache <dir>/feat_cache --cache-dir <dir>/bp_cache"
$PY scripts/mod04e_walkforward.py --seasons 2024 $A --out wf2024.json --rows-out rows2024.jsonl
$PY scripts/mod04e_walkforward.py --seasons 2025 $A --out wf2025.json --rows-out rows2025.jsonl
$PY scripts/mod04e_walkforward.py --seasons 2024,2025 --merge-rows rows2024.jsonl,rows2025.jsonl --out wf.json
```

Wrapper and logs are in the session scratchpad `e1/` directory (`run_e1.sh`, `run2024.log`, `run2025.log`, `merge.log`). Feature building costs
about 9 s per (season, week) on first use and is cached in `feat_cache`, so a restart resumes. A one-week smoke run (`--limit-weeks 1`) was started
and stopped before it finished so the full run could own the feature cache; it is not evidence of anything.

**Result: PENDING.** When `wf.json` exists, record here: per-family market log-loss, model log-loss, paired gain with CI, raw slope, ECE, n,
and whether each family clears the +0.0050 / slope / ECE gate, plus whether the XGBoost benchmark beats the market. State the number of
families tested (8) and that the gate was fixed in advance, so no multiple-testing penalty is added beyond the per-family reading the
preregistration already specifies. Then write the verdict into `docs/analysis/` per CLAUDE.md. A null result is a valid deliverable and leaves
the feature OFF.

## 4. NBA period lines v2 (MOD-PER-v2, refit of MOD-13) -- DONE (agent report; branch checked)

Branch `research/mod-nba-per-v2`, head `a365c8fb8f760d662690166d3d35480b56ac6dd7`, three commits (preregistration `6e83a563` first, then the
build, then a docs note). I checked that the pushed diff touches only `beezy-ops/mod-per-v2/` and that the branch report states the same verdict.
I did not re-run the grading. Numbers below are the agent's.

- **Data not blocked.** v1's frames were rebuilt from GCS (`team_game.parquet`, hoopR pbp 2023-2027) with the ENGINE-01 stage-2 prior algorithm
  (`code/rebuild_t1.py`). v1's own `build.py` run unmodified on the rebuilt frames reproduces all 51 of v1's `metrics.json` numbers to 4.7e-14.
- **Preregistration:** one hypothesis per failed v1 bar and two changes: (1) recency-weighted fit, half-life 365 days; (2) intercept-only
  calibration on the total-over surface. Three variants graded on the holdout (v2, plus two diagnostic ablations), plus the v1 reference;
  the verdict rests on one variant, so no multiple-testing penalty. The holdout is v1's own (not virgin), as the prereg says.
- **Result: PARTIAL on point estimates, same class as v1, and NOT an improvement.** Holdout n = 2,359 games. 2 of 13 bars pass at the point
  estimate (v1 had 4). The only clean, decidable pass is Q1 total log-loss gain +0.0134, 95% CI [+0.0072, +0.0192]. Eight bars are underpowered
  (CIs straddle thresholds).
- **v2 vs v1, same games:** pooled -0.0022, CI [-0.0032, -0.0011] (v2 worse). Recency weighting alone accounts for the loss: it worsened the
  total underprediction and left the margin bias unchanged. Change 2 fixed v1's total-slope artifact (4.09/3.65 down to about 0.85) but the slope
  is too weakly identified to decide against the [0.90, 1.10] band.
- **ECE bar is at the noise floor** at this n: for a perfectly calibrated model the expected ECE is about 0.025, which is the bar, so
  P(pass | perfect) is about 0.45-0.56. The agent did not move the bar.
- **Price witness (BettingPros Q1/1H totals, 2024-25, devigged consensus close):** the market beats the model on both (model minus market
  +0.025 nats Q1, n = 689; +0.045 1H, n = 680). Spreads remain ungradeable on price. No edge is claimed.
- **Forward check (no bars):** 159 games 2026-10-20 to 2026-11-10, pooled gain +0.0067, CI [-0.0052, +0.0178]: direction only.
- **Open caveats (agent's):** v1's published witness numbers differ from its v1 reproduction by 0.0008 (Q1) and 0.0055 (1H), cause unconfirmed
  (probably price library or crosswalk); the prereg says "52 metrics", the correct count is 51.
- **Recommendation:** keep v1 as the reference. If the family is revisited, the ECE bar needs a larger holdout (more seasons) to be testable.
- Reproduce: `export OMP_NUM_THREADS=2 PERV2_DATA=<dir>; sh beezy-ops/mod-per-v2/fetch_data.sh; python beezy-ops/mod-per-v2/code/rebuild_t1.py;
  python beezy-ops/mod-per-v2/code/build_v2.py` (about 75 s), then `pull_prices.py` and `witness_v2.py`; tests with
  `python -m pytest beezy-ops/mod-per-v2/tests` (9 pass per the agent).

## 5. NBA blocks v3 (MOD-BLK-v3, refit of MOD-29) -- DONE (agent report; branch checked)

Branch `research/mod-nba-blk-v3`, head `0639074294faa190be994109fe7a95c7289ce6e8`, four commits (preregistration `e0e8677c` first, then code
`91b35a66`, graded results `143326c3`, kill-ledger row and log `06390742`). I checked that the diff is confined to `beezy-ops/mod-blk-v3/` and that
the branch `BUILD-REPORT.md` verdict matches the agent's message. I did not re-run the grading. Numbers below are the agent's.

- **Verdict: PARTIAL, unchanged from v1 and v2.** Every probability bar passes; the blend witness fails: c* = 0.11 (P(c* > 0) = 0.993,
  n = 14,638) against the 0.15 floor. c* sits between 0.10 and 0.12 for every variant and stage form (bootstrap 5th percentile for the shipped
  variant: 0.04).
- **Bars for the shipped variant AB** (holdout from 2024-10-01, expected minutes >= 20, population n = 38,022): ECE 0.0036 (< 0.028) pass; slope
  0.987 ([0.85, 1.15]) pass; bias -0.23pp (|.| < 1.25pp) pass; dispersion IQR at line 0.5 of 0.234 (>= 0.16) pass; blend witness fail.
- **Preregistration:** committed before any v3 model was fit, bars unchanged. Hypothesis: blend weight is capped by discrimination on the priced
  slice, not by calibration. Two changes: (1) per-player evidence-weighted shrink (the STL-v2 analog); (2) an opponent two-point-attempt volume
  multiplier from the duck02 tables. Variants tried: 3 (A = change 1, B = change 2, AB = both, AB named as shipped in advance) plus a control. No
  extras, nothing re-tuned afterwards, no variant reached 0.15, so no multiple-testing penalty applies to the verdict.
- **Findings.** Change 1 chose no evidence weighting: the preregistered grid (which nests the constant shrink) picked k = 0 and reproduced v1's fit
  (s 0.765, alpha 0.075) with zero fit log-likelihood gain, so STL-v2's lever does not exist for blocks. Change 2 is real on the fit window
  (gamma 1.04, fit log-likelihood gain +42.9) but nearly inert out of time: holdout paired difference -0.0001 +/- 0.0001, and it widened the priced
  bias from -1.44pp to -1.71pp. Priced slice log-loss 0.65635 (model) vs 0.64494 (consensus): gap 0.0114 vs v2's 0.0117.
- **Conclusion (agent's):** the information-bound reading from v2 holds for the third time. The remaining routes are data builds, not refits: the
  rim vs jumper channel split via an ESPN-to-NBA id bridge, and the lone-big lineup anchor. Recommendation: stop refitting blocks; only a new data
  build changes the answer.
- **Data and controls.** Frames rebuilt from GCS (`desktop-mirror/mod48-inputs/` for `player_game_repaired` and `team_game`; priors, T1 and T2
  re-derived with the repo's own stage code; the blocks price frame re-extracted from the BettingPros blocks library with `extract_bp.py` unchanged).
  The rebuilt frame and fit match v1 exactly on every extraction coverage count, r_pop 0.7388, fit row count, fitted (s, alpha), priced join
  (64,602) and K>=3 holdout n (14,638). In-run controls reproduce v1 (c* 0.11, consensus log-loss 0.64494, model 0.66127 vs 0.66128 published) and v2
  (c* 0.10, slope 0.937, bias -1.44pp). Population n (38,022) exceeds v1's 34,035 because the trunk includes the 2026-27 extension, as the STL-v2
  build did; the priced sets are identical to v1 and v2.
- **Could not verify (agent's):** the rebuilt T2 table byte for byte against the VM's (the mirrored `t2_new_*` files are another lane's variant:
  w_competitive and sd_comp match, mu_comp does not), so the end-to-end controls are the evidence. The graded priced parquet is not committed
  (`*.parquet` is gitignored). `kill_ledger_row.json` and `build.log` are gitignored too and were force-added, following v1's ledger precedent.
- Tests: 7 offline tests pass (agent). Reproduce: command block at the end of `BUILD-REPORT.md` (`rebuild_trunk.py`, `build_price_frame.py`,
  `build.py`, then `pytest ../tests`); about 6 minutes, peak 435 MB, `OMP_NUM_THREADS=2`. The agent used its own venv (`venv3` in the scratchpad)
  and did not modify the shared one.

## 6. CBB props extension (assists, threes made, steals, blocks) -- DONE (agent report; branch checked)

Branch `research/mod-cbb-props-extension`, head `fe5d7ca7ec185068d1113fce9365d392dfe92339`, three commits (data audit + preregistration + frozen code
`bf8ab3c2`; addendum 1 and data fix `4418659f`; results and build report `fe5d7ca7`). I checked that the diff is confined to
`beezy-ops/cbb-props-extension/` and that the branch `BUILD-REPORT.md` verdict table matches the agent's message. I did not re-run the grading.
Numbers below are the agent's, from its own runs on this laptop.

### Result summary (all UNVALIDATED; no edge claimed for any stat)

| Stat | Price source | n | Registered verdict | Key numbers (bars: ECE < 0.030, slope 0.85-1.15, abs bias < 1.25pp) |
|---|---|---|---|---|
| Assists | Action Network consensus | 7,406 close player-games | **KILL** | ECE 0.144, slope 0.56, bias -14.4pp; blend uplift LB > 0 only at w <= 0.25 |
| Threes made | Action Network consensus | 6,813 | **KILL** | ECE 0.105, slope 0.67, bias -10.5pp; blend uplift LB > 0 at all six weights, so only the calibration prongs fail |
| Steals | none | not applicable | **PROBABILITY-ONLY PASS**, price bar UNGRADEABLE (weak) | pooled ECE 0.0129, slope 0.954, bias -0.04pp, log-loss gain vs flat prior +0.0047 (LB +0.0036); played-only per-line slopes 0.58-0.81 |
| Blocks | none | not applicable | **PROBABILITY-ONLY PASS**, price bar UNGRADEABLE | pooled ECE 0.0129, slope 0.932, bias +0.03pp, gain +0.0307 (LB +0.0295) |

A probability-only pass is a calibration and accuracy result, not an edge. No forward CLV exists for any of these.

### Diagnosis of the assists and threes KILL (agent's)

- **Registered design flaw:** the calibration grid carried DNP rows as zeros: 29.0% of the grid against 0.4% of priced rows, while the model's DNP
  mass on the grid was only 9.5%. Platt calibration deflated every probability to absorb absences that do not exist in priced rows.
- **Exploratory E1 (conditional on playing)** reduced bias to -4.7pp (assists) and -2.7pp (threes), but slopes (0.58, 0.71) and ECE (0.047, 0.037)
  still fail. E1 is labelled EXPLORATORY KILL and cannot overturn the registered label. Blend uplift is positive at every E1 weight, so the model
  may carry information the consensus lacks while being overconfident near market lines.
- **The same 29% DNP contamination flatters the registered steals and blocks pooled grades.** The played-only E1 version still passes the pooled
  bars (steals gain +0.0036, LB +0.0020).
- **Executable grade is not an edge:** the model fires on almost every under; it shows +2.5% (assists) and +4.8% (threes) at the registered cost
  (open fair price plus 1pp), but -2.2% and -0.1% at the quoted open price including vig, and blanket under bets give about the same. The registered
  cost rule is too generous against 6-9% hold.
- **Not run:** calibrating on prior priced main lines as v1 did. It would be variant 13 or later; priced history only supports it for 2025-26 and
  2026-27.

### Variants and deviations (as disclosed by the agent)

- 8 registered variants (A and B per stat, selected on a 2023-24 outcome-only dev split) plus 4 exploratory E1 variants: 12 total. The E1 lower
  bounds use a Bonferroni-12 penalty (0.4th percentile, 1,000 draws).
- One implementation bug (NaN features on DNP rows) was fixed and the pipeline rerun before any number was final. The agent had seen that first
  run's results (same assists/threes failure) and disclosed it in addendum 1 of `PREREGISTRATION.md`.
- Before registering, the agent had looked at Action Network counts and the consensus level bias (disclosed in the preregistration).

### Data and provenance notes

- Action Network NCAAB assists (52,242 rows, 303 day files) and threes (47,961 rows, 301 day files) cover 2024-11-04 to 2026-12-22. The Action
  Network consensus is a single aggregated quote with unverified timing and constituents, not a POWER-devig across independent books, and has no K>=3
  flag.
- **The outcome data was NOT in GCS.** The agent downloaded the public sportsdataverse MBB release files (from
  `github.com/sportsdataverse/sportsdataverse-data` releases; script `code/fetch_raw.py`) and rebuilt 1,077,388 player-games through 2026-12-22;
  hashes are in `outputs/SHA256SUMS.txt`. This is an internet download of third-party data made by the agent; it was not separately approved in chat
  and the files were not inspected by me. Per CLAUDE.md, a new data source needs its terms checked and recorded before it is built on; the
  sportsdataverse files are also what the earlier CBB builds (MOD-23 to MOD-26) used on the dev VM, but that equivalence is unverified here.
- Could not verify: the BestBook CBB prop tape cited in BNK-24 (not in the bucket); that no other CBB steals/blocks/assists/threes history exists
  (the agent listed the named prefixes, not every object).
- Tests: 9 offline tests pass (agent). Reproduce: see the bottom of `BUILD-REPORT.md`; grading commands
  `CBBEXT_MODE=reg python code/build_model.py blk stl ast fg3m` and `CBBEXT_MODE=E1 python code/build_model.py blk stl ast fg3m` (E1 is exploratory).

### Original audit notes

The data audit (`DATA-AUDIT.md`) states the following.

**Correction to earlier text (data audit).** BNK-24 (Dec 2) and I earlier said no historical CBB assists or threes price series exists. That is true of the
BettingPros library but not of the bank as a whole: Action Network NCAAB props carry two-sided assists and threes from 2024-11-04
(`Odds/actionnetwork_ncaab/assists` and `/threes`). I confirmed in GCS that those prefixes exist (about 620 day files each) and that `steals` and
`blocks` do not. The agent's further claims (row counts, 98.7% player join to ESPN ids, cross-check against BettingPros points) are its own
and unverified by me.

| Stat | Historical price source | Plan as preregistered |
|---|---|---|
| Assists | Action Network consensus close/open, thin (see the result summary above for n) | Price-graded if it meets the qualification rule (>= 2 test folds with >= 1,500 close-priced player-games), same Tier-2 bars |
| Threes made | Same source | Same |
| Steals | None (BettingPros has only 6 forward daily files, 2026-12-17 to 22) | PROBABILITY-ONLY, price bar UNGRADEABLE |
| Blocks | None | PROBABILITY-ONLY, price bar UNGRADEABLE |

Design (from the preregistration): MOD-23 skeleton (expected minutes x per-minute rate x pace, Negative Binomial, DNP zero mass, Platt
calibration on prior seasons); exactly 2 variants per stat (8 candidates in total), with the opponent-context variant adopted only if its paired
log-loss gain over the skeleton has a bootstrap lower bound above 0 on the dev season 2023-24. Disclosed before registering: the consensus itself
carries a +3 to +4pp level bias on the DNP-as-under convention (assists realized over rate 46.6% vs fair 49.6%; threes 43.9% vs 48.0%).
Caveat the agent states: the Action Network consensus is a single aggregated quote with unknown books and an unverified quote time, not a
POWER-devig across independent books and with no K>=3 flag.

## 7. PR #509 and the unrelated red check

PR #509 (docs: CONTEXT.md sections 29-30 + the 12-23 handoff) is open and unmerged. Its `test` check fails on
`tests/test_prophetx_paper_clock.py::test_seed_from_cache_populates_panel_and_extras` (`ModuleNotFoundError: No module named 'panel_fair'`):
`mlb/execution/prophetx/panel_fairs.py:50` loads `panel_fair` from `~/workspace/beezy/panel-fair`, which CI does not have; the module is in the repo
at `beezy-ops/panel-fair/panel_fair.py`. The same workflow also fails on pushes to `main` and on other open PRs, so it is not caused by that docs
diff. Fixing it is a separate concern (its own PR); not started.

## 8. Corrections to things said earlier in the session

- "NFL fringe is still open as code": wrong. The cluster (e) model is merged (`nfl/mod04e/`); what was open is the E1 verdict.
- "CBB rebounds was killed twice": incomplete. v2 was killed; v3 passed Tier-2 blend-only (shadow). CBB points (v1) also passed.
- "No assists/threes price history for CBB": see section 6; Action Network has two-sided history from 2024-11-04.
- Counts of backlog items (E05, T12, T17, E07) come from the section 16 text dated 2026-11-02; some may have been done without being ticked.

## 9. Gotchas found

- Local `main` is stale; always diff against `origin/main`.
- `scripts/mod04e_walkforward.py` is resumable only with `--rows-out` and `--feat-cache`; use `--merge-rows` to combine seasons.
- Changing branches in the worktree that is running a Python job can swap source under it (it is safe only when both branches have the same
  tree). A hook also blocks writing into a different worktree from a session.
- `*.parquet` is gitignored, so agents' graded-row parquets are regenerated by their build scripts, not stored in the branches.
- Many `beezy-ops/` documents cite rulings under `~/workspace/beezy/astra-rulings/` that are not in this repo.

## 10. Next steps

1. Finish section 3 (E1 verdict) and write `docs/analysis/nfl_fringe_e1_<date>.md`; then, per outcome, either open the research PR with the
   verdict or record the LEVEL-ONLY decision. One PR per sport: NFL separate from NBA separate from CBB.
2. Review the three agent branches (read their BUILD-REPORTs, re-run the cheap reproduce commands) before any PR; CLAUDE.md says an agent report is
   unverified until the branch is checked.
3. Fix the `panel_fair` CI failure in its own PR so `main` is green again.
4. Update `beezy-ops/WORKSTREAMS.md` registry rows (MOD-13/MOD-29 follow-ons, CBB props) after the branches land; the register was last
   updated Dec 3.

## How to finish this document

Replace the PENDING block in section 3 with the verdict from the branch's own `BUILD-REPORT.md` (and `wf.json` for E1) and change the
table in section 0. Keep agent-reported numbers labelled as such until you have re-run them.
