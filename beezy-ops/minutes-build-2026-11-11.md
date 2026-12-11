# Minutes-restriction build — Nov 11, 2026

**Status: BUILT, NOT RUN.** Four open PRs against `lmaynor/mlb-betting`, all off main `4effadc9`, none merged, nothing deployed, nothing provisioned. Per Luc's instruction ("do the build but don't trigger the run yet"): no historic RotoWire pull was executed, no designation archive parse over history was run, no backtest was run, no Cloud Run job executed, and no banked data was written to GCS. Every runner ships disabled by default with a two-key gate (an `--execute` flag AND an opt-in env var), and that gating is verified by tests, not just claimed. Per-lane detail: `minutes-build-parts/lane1-designations.md`, `lane2-arm-s.md`, `lane3-prose.md`, `lane4-arm-t.md`.

**80 new tests, all passing.** Baseline on main is 6 failed / 3 errors (pre-existing environment items). No lane added a failure to any suite it touched; the two lanes that saw failures in neighboring suites reproduced them identically on pristine main or on reruns (details per PR below).

## The PRs

### PR #230 — Designation banking (Lane 1)
https://github.com/lmaynor/mlb-betting/pull/230 · branch `feat/nba-designation-banking`

- `scripts/bank_nba_designations.py` — guarded runner wrapping the existing `nba/data/nba_injury_report.py` backfill (the pdftotext-geometry parser, per-version banking at `NBA/injuries/official/{date}/report_{HHMM}` with `report_ts_et` preserved, already existed; this lane productionized the trigger). Day set from `--days`, `--start`/`--end`, or `--box-dir` + `--seasons` (hoopR game days); stamps default (13, 17) ET, `--all-hours` for all 24. Plan mode prints `days × stamps = N reports` and the target prefix.
- `nba/data/designation_sources.py` — the two alternate/live sources. **ESPN adapter implemented**: `espn_snapshot_to_designations()` aligns a banked `injury_bank` snapshot to the designation columns (poll time as `report_ts_et`, unknown game fields left `None`, ESPN-only statuses like Day-To-Day passed through unremapped, unknown teams dropped and counted). **SportsDataverse adapter deliberately stubbed**: their public release notes document 8 columns (`report_datetime`, `current_status`, `report_player_name`, `reason`, `game_id`, `team_id`, `person_id`, `match_method`) but do not pin the full schema, so it ships as an interface raising `NotImplementedError` with the expected mapping and the rationale documented (official PDF stays primary: durable source of truth, raw PDFs banked beside the parses). Executing with `--source sportsdataverse` fails closed rather than falling back.
- `Dockerfile` — main had no apt line at all; `poppler-utils` install added with the fail-closed note (the parser raises `PdfToolMissing` without it) plus a COPY for the runner. **The image was not built.**
- Gate: BOTH `--execute` AND `MINUTES_RUN_ENABLED=1` required; missing either prints the plan and exits 0. Tests tripwire `backfill` / `fetch_report` / `storage.write_bytes` across all four gate combinations (all zero) plus a positive control.
- Tests: **14 new passed**; adjacent suites (injury_report, injury_bank, official_availability, espn_injuries, backfill_ev_history, build_all_images, deploy scripts) **174 passed, 0 failed**; NBA-wide sweep 456 passed on repeat runs. One earlier sweep showed 5 failed / 2 errors in unrelated props/model suites; it did not reproduce on two reruns and is disclosed in the PR body.

### PR #229 — Arm S backtest harness (Lane 2)
https://github.com/lmaynor/mlb-betting/pull/229 · branch `feat/minutes-arm-s-harness`

- New package `nba/minutes_restriction/`: `cases.py` (absence-spell detection per player-team stint, prior-8 baseline with ≥5 played required, return + game-2 case construction, COACH_DECISION role-loss exclusion, decision-time designation selection), `features.py` (decision-time-only feature matrix), `arm_s.py` (naive predict-baseline arm + Ridge walk-forward), `grade.py` (the pre-registered bars as a verdict: ≥15% MAE cut on the missed ≥4 injury cohort, ≥10% on the full population, calibration within ±0.05 per missed band; empty cohorts fail closed), and `scripts/minutes_arm_s_backtest.py` (guarded CLI, local paths only).
- Design calls worth knowing: **single fit on dev seasons 2021-22 → 2023-24 applied unchanged to both test seasons** (an expanding refit was rejected so the no-test-season-in-any-fit property holds literally); **`started` is excluded from model features** because lineups publish ~30 min pre-tip, after the T-60 decision time, so it would leak (kept as a descriptive column); bars are graded on the primary population pooled, game-2 is a supplementary cohort only; the absence classifier mirrors `nba.props.espn_data.classify_reason` rule-for-rule with a parity test.
- Case schema (the Lane 4 join contract) is in the `__init__.py` docstring: `case_id … realized_ratio, case_class, is_game_two` plus team/opponent/season/injury detail columns.
- Honesty property tested directly: a post-cutoff designation upgrade never appears in features; the last report ≥60 min pre-tip wins.
- Tests: **20 new passed** (spell detection incl. mid-season team change, baseline math, cutoff honesty, boundary verdicts at exactly 15.0% vs 14.9%, fit/test disjointness + determinism, CLI refusal with loaders mocked to raise). Neighboring suites showed 8 failures in this lane's venv; the identical 8 failed / 13 passed reproduced on a pristine `4effadc9` worktree with none of the lane's files present, so they are pre-existing environment failures, not regressions. CLI reads local paths only, so a future run needs the frames exported locally first; with no reports frame supplied it still builds return cases with designation features null, and the plan text says so explicitly.

### PR #228 — RotoWire historic prose puller (Lane 3)
https://github.com/lmaynor/mlb-betting/pull/228 · branch `feat/rotowire-prose-puller`

- `nba/data/rotowire_archive.py` — player-page + cursor-AJAX puller (`get-more-updates.php`, `numUpdates=100`, stops on `noMoreUpdates` or when the cursor passes the player's oldest needed window), fragment parser (headline/date/body/injury tag; RotoWire's gated ANALYSIS excluded; order preserved; superseded and contradictory updates retained and timestamp-ordered, never cleaned), case-set builder from hoopR box scores (default missed ≥4 / baseline ≥18; `--wide` for the ≥2 / ≥15 design population plus designation cases), local window slicing ([return −10d, return] inclusive), and banking via `mlb_core.storage` to `NBA/news/rotowire_archive/` (per-player raw responses verbatim, then parsed JSONL sorted by timestamp; dedupe on (player_id, published_ts, headline); records carry both the displayed date and the cursor-precise timestamp). The forward **RSS variant** (rotowire.com/rss/news.php?sport=NBA) is in the same module, same record shape. Declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)` on every request; pacing ≥2.5s, configurable.
- Gate: BOTH `--execute` AND `ROTOWIRE_PULL_ENABLED=1`; no `--execute` → dry-run plan, exit 0; `--execute` without the env flag → refusal, exit 2. Tests assert zero session calls and zero storage writes on both refusal paths.
- **Live fetches used: 0.** All fixtures are synthetic/hand-built from the corrected check doc's structure (the blurb texts are the short factual Kawhi Jan-2025 items quoted there, including the contradictory Jan 3 pair, which the tests assert both survive in served order). Two real parser bugs were caught and fixed by the tests.
- Tests: **21 new passed**; adjacent injury_bank + espn_injuries suites pass too (36 combined).
- Caveat for the future run: `resolve_player`'s search route is coded against the documented player-URL pattern and tested only against a fake session. Verify it on the three seed players (Embiid 3572, Kawhi 3195, Banchero 5700) when the player map is assembled, before the full pull.

### PR #227 — Arm T backtest harness (Lane 4)
https://github.com/lmaynor/mlb-betting/pull/227 · branch `feat/minutes-arm-t-harness`

- `nba/minutes_restriction/decisions_client.py` — Decisions API client (model `gemini-decision-1`): ONE batched `choice` call per case over [out, heavy_restriction, light_restriction, full_workload], 20.0s hard timeout, **fail closed** — timeout, HTTP error, or malformed response makes the case an abstention (excluded from grading, counted and reported), never a defaulted band. Key from env `GEMINI_API_KEY` only; the Secret Manager (`gemini-api-key`) wiring is documented in the trigger command below (the repo has no existing Secret Manager helper pattern to reuse).
- `nba/minutes_restriction/arm_t.py` — loaders for Lane 2's case schema, Arm S predictions (`pred_ratio` or `pred_minutes`), designations, and Lane 3's prose JSONL; blurb slicing enforces `published_ts <= decision_report_ts` (a blurb one minute after decision time is excluded, exactly-at is included — tested); dev calibration fits per-predicted-band mean realized ratio plus realized-band base rates on 2021-22 → 2023-24 (spike priors full ~36% / light ~38% / heavy ~27% are fallback only); band-mapped predictions in expectation form; the S+T combiner with a dev-fitted shrinkage weight.
- `nba/minutes_restriction/grade_t.py` — the pre-registered kill bar as a pure verdict function: PASS requires ≥10% relative AND ≥0.4 min absolute MAE improvement over Arm S on the same cases at n≥150 shared non-abstention cases, AND band log-loss beating the dev base-rate distribution; otherwise KILL, or INSUFFICIENT_N below n=150. Abstention rate reported alongside; the combiner is graded informationally.
- `scripts/minutes_arm_t_backtest.py` — guarded CLI; without `--execute` it prints the plan, constructs no client, and makes no HTTP.
- Tests: **25 new passed**, mocked transports only, **zero live Decisions calls**. Full-suite collection clean (3,774 tests, no errors).
- Note for the eventual run: the response parser targets the canonical `answers[0]` shape from the verified smoke test and abstains on anything else, so the first triggered run doubles as the live-format confirmation, still fail-closed if the shape differs.

## Known merge-order item

PRs #229 and #227 both create `nba/minutes_restriction/__init__.py` (Lane 2's carries the case-schema docstring; Lane 4's is deliberately export-free). Whichever merges second will conflict on that one file, trivially: keep Lane 2's version. No other file overlap exists between the four PRs (Lane 1 touches the Dockerfile; Lanes 3 and 4 add disjoint new files).

## Not built, by design

The **prop arm** has no code in this block. Its grading is forward-only by construction (the banked line history is opener + near-tip snapshot, so historical CLV against the close is ~0 by definition), and its spec stands in the spike: at the first intraday snapshot at/after decision time, bet the under at named soft books (BetRivers, Caesars, theScore, BetMGM; Novig/ProphetX where listed) when implied − predicted ratio ≥ 0.12, points graded separately from rebounds/assists/PRA; promote at n≥200 with ROI ≥ +3% (CI excluding 0) and mean CLV ≥ +1.5%; kill at mean CLV ≤ 0 at n≥150 or ROI CI including 0 at n=300. Building its live grading scaffold only makes sense once the forward odds snapshots and the Arm S predictions exist to grade against.

## Trigger commands (for when Luc says run)

Run order: merge the PRs (Luc's call) → 1 → 2 → 3 (map assembly first) → 4. Lanes 2 and 4 read local files, so banked frames are exported locally before their runs.

```bash
# 1. Designation backfill, 2021-22 -> today (needs poppler: present on this VM;
#    in-image once PR #230's Dockerfile change is merged and the image rebuilt)
MINUTES_RUN_ENABLED=1 python scripts/bank_nba_designations.py --execute \
  --box-dir <hoopr mirror dir> --seasons 2025 2026
#    (full history: widen --seasons / use --start + --end; --all-hours for every stamp)

# 2. Arm S backtest (fit 2021-22 -> 2023-24, grade 2024-25 + 2025-26 vs the bars)
~/workspace/.pra-venv/bin/python scripts/minutes_arm_s_backtest.py \
  --box-path <local hoopR player_boxscores> --reports-path <local banked official reports> \
  --out-json report.json --out-md report.md --execute

# 3. RotoWire historic pull (assemble the player map first; verify resolve_player
#    on Embiid 3572 / Kawhi 3195 / Banchero 5700 before the full pass)
ROTOWIRE_PULL_ENABLED=1 python3 scripts/pull_rotowire_prose.py --execute \
  --players-csv <player_map.csv> --boxscores <banked hoopR player_boxscores> [--wide] [--delay 2.5]
#    Forward RSS banking thereafter:
ROTOWIRE_PULL_ENABLED=1 python3 scripts/pull_rotowire_prose.py --execute --rss

# 4. Arm T backtest (calibration fit on dev cases, kill bar judged on test cases)
GEMINI_API_KEY=$(gcloud secrets versions access latest --secret=gemini-api-key) \
  python3 scripts/minutes_arm_t_backtest.py --execute \
    --dev-cases <dev_cases.parquet> --cases <test_cases.parquet> \
    --arm-s-dev <arm_s_dev.csv> --arm-s <arm_s_test.csv> \
    --prose <prose_corpus.jsonl> --out <out_dir>
```

## Blocked

Nothing is blocked. Two items are intentionally deferred to the first triggered run, both fail-closed in the meantime: Lane 3's `resolve_player` live verification (seed players first), and Lane 4's Decisions response-shape confirmation. The SportsDataverse designation adapter is an intentional stub (schema not pinnable from public docs); the official PDF path is complete and primary.
