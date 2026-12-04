# Minutes program — merge + run, Nov 11, 2026

Luc's direction: "Let's merge all this and get it running." This run merged the four
minutes-program PRs (#227, #228, #229, #230) and triggered the runs held under the
earlier "don't trigger the run yet" instruction. Scope: the minutes stack only.
PRs #218–#226 untouched; nothing provisioned; no production deploy.

## Phase 1 — Merges (all complete)

Verified before merging: all four PRs OPEN, non-draft, bases on main `4effadc9`;
#228's head was the anonymized `3ff4a2d`.

| PR | Result | Merge SHA |
|---|---|---|
| #230 designation banking | merged | `ddb5f96db57efb06149a7b4ce8651601fea6da44` |
| #228 prose puller (anonymized) | merged | `d6c65c51a830dad482e3a03bb781ddb5c99a6ad2` |
| #229 Arm S harness | merged | `897f3064e558ced5e5e0e26eba4e1c431c06f174` |
| #227 Arm T harness | **conflicted as predicted** (405 merge conflicts) on `nba/minutes_restriction/__init__.py`; superseded by replacement **PR #231** | `2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f` |

Replacement route for #227: branch `feat/minutes-arm-t-harness-v2` off post-#229 main,
carrying all of #227's files byte-identical to its head `e9d91e4350` (md5-verified for
all six files before the swap) EXCEPT `__init__.py`, so the merged tree keeps #229's
version (the case-schema docstring). #227 was commented and closed as superseded.

**Final main HEAD: `2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f`.**

Merged-tree spot checks (all HTTP 200 on main): `scripts/bank_nba_designations.py`,
`scripts/minutes_arm_s_backtest.py`, `scripts/minutes_arm_t_backtest.py`,
`scripts/pull_rotowire_prose.py`, `nba/data/rotowire_archive.py`,
`nba/data/designation_sources.py`, and the full `nba/minutes_restriction/` package
(`__init__` = #229's version, `cases/arm_s/features/grade` + `arm_t/decisions_client/grade_t`).

**Anonymity check on the merged puller: PASS.** `nba/data/rotowire_archive.py` on main
carries `USER_AGENT = "…(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"` at lines
85–89; the declared Beezy Research UA appears nowhere in the merged puller.

## Environment notes (run-time, no repo changes)

- The documented venv (`~/workspace/.pra-venv`) cannot read parquet here (its pyarrow
  26 requires NumPy ≥2 while the venv resolves system NumPy 1.26). Runs use a fresh
  `~/workspace/.minutes-venv` (pandas 2.2.3, numpy 2.1.3, pyarrow 26, sklearn 1.9.1).
- `mlb_core.storage` writes to GCS only when `GCS_BUCKET` is set, and the storage
  client needs ADC + project. Working env, used for every run below:
  `GCS_BUCKET=concrete-crow-445205-m4-mlb-data`,
  `GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4`,
  `GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json`
  (verified with a write/read/delete probe before any run).
- A first launch without `GCS_BUCKET` banked ~110 reports into a stray local
  directory (the storage layer's Windows default path inside the clone); it was
  killed, the directory deleted, and the run relaunched against GCS. No bad data
  reached the bucket.

## Run 1 — Designation backfill (COMPLETE)

Invocation (per the merged runner's actual CLI): game days from the hoopR mirror,
seasons ending 2022–2026 (the full fit/judge span: fit 2021-22→2023-24, judge
2024-25 + 2025-26). **1,064 game days (2021-10-19 → 2026-06-13).**

Stamp choice: hours 11–23 ET (13 stamps/day, 13,832 reports), not the runner's
(13, 17) defaults and not all 24. Rationale: the pre-registered decision rule is
"last report ≥60 min pre-tip"; the 11:00 stamp is the earliest that can serve a
12:00 ET tip, the 21:00 stamp serves the latest tips, and the (13, 17) defaults
would miss final-hour designation flips before evening tips. Overnight stamps
(00–10) can never be the last report ≥60 min before any NBA tip time once the
11:00 stamp exists.

Execution and restarts: the backfill is resumable (banked reports are skipped),
which mattered — the VM/runtime restarted three times during the run, killing the
worker fleet twice. Each relaunch had to re-skip its banked prefix at the same
per-request latency (~3s per storage check through the egress proxy), so after
the second kill the run was restructured rather than relaunched blind:

1. Phase A (8 chunk processes, all 13 stamps): banked 6,284 versions before the
   second restart kill. A 65-report GCS benchmark slice (2024-01-15 → 2024-01-19)
   had completed first with 0 failures as a smoke test.
2. Phase B (restart-safe driver, decision stamps first): a planner computed the
   decision-relevant stamp set per day from actual tip times in the box scores —
   {hour(tip − 60 min) for that day's games} ∪ {13:00, 17:00} — and the still-
   missing pairs: **2,880 pairs over 575 days**, run as 82 signature groups with
   a 9-worker pool. Completed in full (~75 min at 40–53 reports/min).
3. Phase C (top-up, completed after Run 2): the same driver filled the
   remaining non-decision stamps (4,697 pairs at phase start) so the bank is
   the complete 13-stamp archive, not just the decision subset.

**Final banked totals** (GCS `NBA/injuries/official/`): **13,729 parsed CSVs +
13,723 raw PDFs across 1,059 days** — 99.3% of the 13,832 (day × stamp) pairs.
Per season ending: 2022: 2,768 · 2023: 2,752 · 2024: 2,698 · 2025: 2,778 ·
2026: 2,733. Every banked version carries its `report_ts_et` (verified: the
2024-01-15 17:00 stamp banks `report_ts_et` 2024-01-15T17:30:00-05:00, 133
player rows, full designation columns). Files: `report_{HHMM}.csv` +
`raw_report_{HHMM}.pdf`.

The 103 unbanked pairs are parse failures / not-published stamps. The only
days with NO banked version are the five All-Star Sundays (2022-02-20,
2023-02-19, 2024-02-18, 2025-02-16, 2026-02-15), which have no regular-season
games and therefore no cases. Remaining failure concentration: a stretch of
2022-02-24 → 2022-03-03 (~5 stamps/day) and scattered 1–2 stamps on a few
playoff days; where a decision stamp failed, the Arm S loader falls back to
the previous stamp for that game. Failed versions bank nothing
(parse-then-bank), so a later re-parse would need the fetch repeated.

## Run 2 — Arm S backtest: **Verdict FAIL** (one bar of three)

Exported the banked CSVs locally (`gcloud storage rsync`, PDFs excluded;
9,153 files at export time) and graded against the hoopR box scores. Fit on
dev seasons 2021-22 → 2023-24 only (**n_train = 3,172 cases**, single fit, no
mean-ratio fallback); judged on 2024-25 and 2025-26 separately and pooled.

| Pre-registered bar (pooled test) | Required | Observed | Result |
|---|---|---|---|
| Missed ≥4 injury MAE cut vs naive | ≥ 15% | **26.2%** (naive 6.72 → Arm S 4.96 min, n=227) | PASS |
| Full-population MAE cut vs naive | ≥ 10% | **6.7%** (naive 5.10 → Arm S 4.76 min, n=1,947) | **FAIL** |
| Calibration, max missed-band \|pred − realized ratio\| | ≤ 0.05 | 0.045 | PASS |

Per test season, full population: 2024-25 cut 5.8% (n=1,113; missed ≥4: 22.1%,
n=126); 2025-26 cut 7.8% (n=834; missed ≥4: 30.3%, n=101). Game-2 cohort
(supplementary, not barred): 7.6% pooled (n=340). Pooled calibration by missed
band (pred vs realized ratio): 0: 0.997/0.978 · 1: 0.957/0.980 · 2-3:
0.914/0.928 · 4-9: 0.875/0.860 · 10+: 0.801/0.756. Two per-season bands flagged
just over the line (2024-25 10+ at 0.056; 2025-26 4-9 at 0.052); the bar as
implemented judges the pooled table, which passes.

Reading: the structured arm does exactly what it was built for on genuine
return cases (a 26% MAE cut where players miss real time), but the pooled
population is dominated by missed-0/1 cases where the naive baseline is
already near the floor, so the overall cut lands at 6.7% against a 10% bar.
The harness's own verdict is FAIL and that is the recorded verdict; the
missed ≥4 cohort is the segment the spike identified as tradeable, and the
prop arm remains forward-only by design. Full grading tables: the harness's
own report was written to `~/workspace/minutes-run-data/arm_s_report.md` /
`.json` (run artifacts, not repo files).

**Performance finding (matters for any rerun and for Arm T wiring):** the
merged harness could not finish this run as-is on this VM. `build_cases`
calls `select_designation` for every eligible rotation player-game, and that
function full-scans the ~800k-row normalized reports frame on every call; the
unmodified CLI burned 52 CPU-minutes without finishing (a first attempt was
also killed by a runtime restart at ~9 min). The graded run therefore used a
run-time monkeypatch (no repo code changed): `select_designation` replaced by
an indexed equivalent that pre-groups reports by (player, team, date) and
scans only that ≤13-row group, with identical cutoff, winner, and tie-break
semantics. Equivalence was asserted before the run on 400 sampled real
player-games (original vs indexed: **0 mismatches**, including None results),
and the patched pipeline completed end-to-end in ~7 minutes. A follow-up PR
should add the index inside `build_cases` so the stock CLI is runnable at
full scale; until then the stock CLI is effectively unusable for
multi-season runs.

## Run 3 — RotoWire historic pull: STOPPED at seed verification (nothing banked)

Per the run plan, the player map's resolver was verified live on the three seed
players before any pull. **Verification failed, so the lane was stopped and nothing
was pulled**, per the pre-agreed stop rule.

- `resolve_player` (as merged) queries `https://www.rotowire.com/search?query=<name>`.
  That endpoint returns **HTTP 404** on the live site (314 KB error page, no player
  links). Results: Embiid → None, Banchero → None, Kawhi → one transient proxy
  error during the same window; a follow-up diagnostic confirmed the 404 and that
  the page contains no player-page links at all. The expected IDs (3572 / 3195 /
  5700) were not obtained for any seed.
- This is a resolver defect, not a site-access failure: the Nov 11 depth check
  proved the player-page and cursor-AJAX routes work (Embiid's archive paged 900
  updates). The search route the lane was coded against was only ever tested
  against a fake session.
- Recommended fix (not improvised under this run's authorization): rework
  `resolve_player` against a live route (the site's typeahead/autocomplete or the
  player index), re-verify the three seeds, then run the pull as planned
  (~1,700–2,400 requests, ≥2.5s pacing, anonymized headers as merged — the merged
  module's UA was confirmed generic before the attempt).
- Side effect on Run 4: see below.

## Run 4 — Arm T backtest: BLOCKED on Run 3 (not run, $0 Decisions spend)

Arm T grades the text classifier on the RotoWire prose corpus. With Run 3 stopped,
no corpus exists, and no alternate corpus exists (our ESPN banking discards the
comment text; ESPN's per-athlete news endpoint 403s from this network — both
established Nov 11). Running the harness on designation-only inputs would grade a
different classifier than the pre-registered text arm and would corrupt the kill
bar's meaning, so it was not run in degraded form. The upfront-cleansing step is
likewise deferred: it is a run-time view over the corpus that does not exist yet;
when the pull is fixed and run, cleansing applies then (banked raw is never
altered). Decisions tokens spent: **0**. Abstentions: n/a.

What unblocks Runs 3–4, in order: (1) resolver fix PR + seed re-verification;
(2) the historic pull; (3) Arm S prediction frames for the prose-covered cases
(the Arm S run below produces the case/prediction wiring); (4) Arm T with the
cleansing view and token accounting.

## Closing summary

- **Merges:** #230, #228, #229 merged directly; #227 superseded by replacement
  #231 (known `__init__.py` conflict). **Final main HEAD
  `2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f`.** Anonymized UA verified in the
  merged puller.
- **Run 1 (designations): COMPLETE.** 13,729 report versions banked with raw
  PDFs (99.3% of 13,832 pairs; all regular-season days covered; the only
  empty days are the five All-Star Sundays).
- **Run 2 (Arm S): FAIL** on the full-population bar (6.7% vs 10%); missed ≥4
  bar passed at 26.2%; calibration passed at 0.045. Harness graded via a
  validated run-time index patch (equivalence 400/400) because the stock CLI
  cannot finish at full scale — follow-up PR recommended.
- **Run 3 (RotoWire pull): STOPPED** at seed verification (resolver's search
  endpoint 404s); nothing banked. Follow-up PR recommended for `resolve_player`.
- **Run 4 (Arm T): BLOCKED** on Run 3. Decisions spend: **$0** (0 tokens).
  Cleansing step deferred with the corpus it operates on.
- Nothing was provisioned, no schedulers created, no production image built
  or deployed; PRs #218–#226 and the soccer-dc branch were not touched.
- Run artifacts live in `~/workspace/minutes-run-data/` (Arm S report JSON/MD,
  all run logs, the planner/driver scripts, the indexed-run driver with its
  equivalence check) and the run clone at `~/workspace/mlb-betting-minutes-run`.
