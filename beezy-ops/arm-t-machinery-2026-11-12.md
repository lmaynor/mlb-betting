# Arm T machinery build: complete. PR #243 open. Graded run NOT run.

Thu Nov 12, 2026. Coordinator report for the Arm T (text arm) machinery build under Argon's minutes-program rulings (`~/workspace/beezy/profitability/argon-minutes-program-VERBATIM-2026-11-11.md`, Q1/Q4/Q5).

**Bottom line:** Everything up to the graded gate is built, tested, and proven on real data, and sits in OPEN PR #243 (stacked on PR #242; merging is Luc's call). The prediction path works live after one real defect was found and fixed: the shipped Decisions client's request envelope did not match the live API and was rejected with HTTP 400. The graded run remains gated on (1) the full NBC corpus, (2) a frame-provenance decision, (3) Luc's go. All three are stated precisely at the end.

- PR: https://github.com/lmaynor/mlb-betting/pull/243 (head `feat/arm-t-loader-machinery` @ `a3e9665`, base `feat/arm-s-designation-index`)
- Branch base decision: branched off #242's branch (head `dd2b52c` locally, `debff60` remotely; same content) rather than main, because it carries `build_designation_index`, the indexed `select_designation`, and the per-case prediction export the graded comparison needs.
- Local commit: `0704608` in worktree `~/workspace/mlb-betting-arm-t-loader`.

## What was built

| File | What it does |
|---|---|
| `nba/minutes_restriction/arm_t_config.py` | Frozen config: Q1 graded bars encoded (cohort Arm S MAE 4.96, target 4.46, >=10% relative AND >=0.4 min, n>=150 non-abstaining, abstention caps 33.9% of 227 / 20.0% of 364 grouped, log-loss >=0.010 nats at p<0.05 date-clustered paired); Q4 contract constants (windows, caps, workload token list verbatim, mention weight 0.25x); Q5 constants (decision lead 60m, fallback window [tip-360m, tip-60m], strata cutoff 2018-09-15T23:59:59Z, stamp grid); season splits (fit 2021-22 to 2023-24, judge 2024-25 + 2025-26). |
| `nba/minutes_restriction/prose_loader.py` | The loader. Dual-corpus adapters (NBC parsed JSONL + mentions dir; RotoWire parsed JSONL) into one ProseItem shape; pooled corpus with corpus_key dedupe and mention-reference resolution; decision-time resolution over the banked stamp calendar with the Q5 fallback amendment; run-time cleansing view (HTML-unescape, whitespace collapse, narrow boilerplate strip, retro-edit strip when updated_ts > freeze); Q4 slicing (subject <=5 in 14d, mentions as sentence excerpts with last-name AND workload-token filter, <=2 in 72h, separate field; zero-subject abstention before any API call); per-case audit (raw/cleansed token counts, item counts, drop counts); corpus completeness check. |
| `nba/minutes_restriction/decisions_client.py` | Additive: optional `mentions` rendered in a separate context section under the Q4 weight header (default None = byte-identical old context). Plus the envelope fix (next section). |
| `scripts/minutes_arm_t_run.py` | Guarded runner. Plan-only by default (reads nothing). `--smoke` slices corpus-covered cases and writes `case_prose_audit.csv`, `prose_inputs.jsonl`, `smoke_summary.json`. `--classify N` (with `--smoke`) hard-capped at N<=10, requires GEMINI_API_KEY. `--graded` refuses (exit 2) unless corpus == nbc AND completeness passes (386/386 banked); even then stops at "gate open" without `--execute`. |
| `tests/test_minutes_arm_t_loader.py` | 20 tests: mention filter requires BOTH conditions, mention window/cap, zero-subject abstention + classifier never called on abstention, subject window/cap (most recent 5, oldest-first, item exactly at freeze included), strata cluster + date rule + banked flag, midnight-stamp cluster exemption, pre-spell drop, retro strip, all five decision-time paths, completeness arithmetic, mention header wiring, predict wiring, is_subject type-bug regression. |

Tests: **70 passed** total (20 loader + 26 existing Arm T + 24 Arm S), `~/workspace/.pra-venv/bin/python -m pytest`.

## Headline finding: the Decisions client envelope was wrong; fixed and proven live

The client shipped in PR #231 sent `{"model", "context", "questions": [{...}]}` and parsed `answers` as a list. The live API (Google Decisions API, launched Nov 11, 2026) takes `{"model", "input", "questions": {"<id>": {"type", "instructions", "criteria"}}}` and returns `answers` as a map keyed by question id. Evidence trail, all saved:

1. First live attempt with the shipped envelope (20s timeout): 3 abstentions, all reason `timeout`, fail-closed as designed (`~/workspace/arm-t-smoke-data/smoke-nbc/smoke_summary.json`, classify_results).
2. Direct transport probe captured the API's actual error body in 0.4s: HTTP 400, `{"error": {"message": "Unknown parameter 'context'.", "code": "invalid_request"}}` (`~/workspace/arm-t-smoke-data/smoke-nbc/classify_live_probe.json`).
3. The Nov 11 sentinel smoke that appeared to verify this endpoint used its own request construction, not this client's; no copy of its body exists in the workspace (searched). The client's docstring claimed a verification that never covered its own envelope. The docstring now says so.

Fix: `build_request` emits the published envelope (band criteria text aligned to the harness's realized-band thresholds: out = 0 min, heavy <70% of baseline, light 70-90%, full >=90%); `_extract_answer` reads the keyed map and fails closed on anything else. Existing client tests updated to the real shape (their intent unchanged).

Live proof after the fix (Nov 12, key from Secret Manager `gemini-api-key`, value never printed or logged): `--classify 3` on NBC smoke cases returned 3 real classifications, zero abstentions (`~/workspace/arm-t-smoke-data/smoke-nbc-live/smoke_summary.json`):

| Case | Band | Confidence |
|---|---|---|
| 401359943-3059318-designation (Embiid) | out | 0.859 |
| 401360023-3213-designation | full_workload | 0.915 |
| 401360109-4066436-designation | out | 0.434 |

Full probability distributions for all four bands in the artifact. The whole run (corpus load + 696-case slice + 3 calls) took 48s wall; each call stayed inside the 20s hard timeout.

## Machinery smoke results (not a grade)

Case frame for both corpora (identical case set and decision times, per the brief): rebuilt with #242's `build_cases` over local hoopR box scores (173,098 rows) + the COMPLETE GCS reports mirror (13,729 files): **5,365 cases** (designation 3,823 / return 829 / game_two 713), dev 3,151. Artifacts: `~/workspace/arm-t-smoke-data/case_frame.parquet`, `case_frame_checks.json`.

### RotoWire (dev harness) — `~/workspace/arm-t-smoke-data/smoke-rotowire/`

| Metric | Value |
|---|---|
| Corpus | 258 files / 71,193 rows (matches the recorded pull exactly) |
| Cases covered / loaded / abstained | 3,367 / 3,111 / 256 (all `zero_subject_items`) |
| Fallback-stamp cases / exclusions | 398 / 0 |
| Strata drops / pre-spell drops / retro strips | 0 / 373 / 0 |
| Mention items considered / admissible | 0 / 0 (corpus property: RotoWire items are single-player) |
| Tokens raw -> cleansed | 753,539 -> 325,117 |
| Designation cross-check vs frame | 2,874 checked, 0 mismatches |
| Q1 cohort (test, missed>=4, injury, non-game-two) | covered 149 of 227, loaded 147, abstained 2 |

Cohort consequence: even a complete RotoWire corpus cannot reach the n>=150 bar (147 loaded). Coverage binds, which is exactly why the graded source is NBC.

### NBC snapshot (27 players banked at snapshot) — `~/workspace/arm-t-smoke-data/smoke-nbc-live/`

| Metric | Value |
|---|---|
| Corpus | 27 files / 8,267 rows |
| Cases covered / loaded / abstained | 696 / 605 / 91 (all `zero_subject_items`) |
| Fallback-stamp cases / exclusions | 95 / 0 |
| Strata drops / pre-spell drops / retro strips | 0 / 0 / 0 (8 strata cluster keys exist corpus-wide, none in any case window) |
| Mention items considered / admissible | 347 / 291 |
| Unresolved mention refs | 142 (items banked under not-yet-pulled players; resolves as the pull completes) |
| Tokens raw -> cleansed | 613,478 -> 238,128 |
| Designation cross-check vs frame | 638 checked, 0 mismatches |
| Q1 cohort | covered 24, loaded 21, abstained 3 |

Graded gate, verified by execution after all changes: `--graded` on NBC exits 2 ("corpus incomplete, 27 of 386 resolved players banked"); `--graded` on RotoWire exits 2 (wrong corpus); `--classify 99` exits 2 (cap 10); plan mode reads nothing.

## Hand-checks (independent recomputation from raw banked files)

Script `~/workspace/arm-t-smoke-data/extract_hand_checks.py`, output `~/workspace/arm-t-smoke-data/hand_checks.json`. The recompute does not use the loader: it pools the raw files, dedupes by corpus_key, assigns case role by `subject_player`, and re-derives each window.

1. **Embiid, NBC. Case 401585721-3059318-designation, game 2024-04-02, games_missed 29.** Freeze 2024-04-02 18:30 ET (not a fallback). Loader subjects = independent subjects, exact match, 4 items: Mar 27 22:01 UTC (Nurse "very good likelihood", banked on De'Anthony Melton's page with `subject_player` = Embiid; pooled resolution is what finds it), Apr 1 14:49 UTC (Wojnarowski via ESPN, expected to return this week), Apr 2 21:56 UTC (questionable for Tuesday vs Thunder), Apr 2 22:19 UTC (Wojnarowski, expected to make his return Tuesday). The next item, Apr 2 23:09 UTC ("will make his return to the lineup... and start"), is correctly EXCLUDED: it published 39 minutes after the freeze. (The NBC pull deliverable's spot-parse quoted it because it read the page without a decision-time cutoff.) Mention: 1 item, the Tyrese Maxey item, admissible only via its Embiid sentence ("...and Joel Embiid (left meniscus procedure) is out."), which contains the last name AND the token "out". Tokens 444 raw -> 351 cleansed.
2. **Kawhi Leonard, RotoWire. Case 401585572-6450-designation, game 2024-03-12, games_missed 1.** Freeze 2024-03-12 20:30 ET (not a fallback). Loader subjects = independent subjects, exact match, 5 items (Questionable for Tuesday; Exits early Tuesday with back issue; Good to go Tuesday; Considered questionable; Travels with team). Corpus caveat, machinery faithful: RotoWire stamps are date-granular (00:00 UTC), so two items stamped Mar 13 00:00 UTC land 30 minutes inside the freeze, and the "Exits early" item (in reality post-game) is stamped pre-tip. The loader slices on the banked stamps as specified; the graded NBC corpus carries full timestamps and does not have this hazard. Tokens 374 -> 126. Note: Kawhi's 2025-01-04 return case (missed 37, baseline 33.62, return minutes 19.0) exists in the rotowire-fix gap set (`cases_gap.json`, 1 of the 1,318) but NOT in the Arm S grading frame; all 11 frame cases for him are designation-class. See the provenance fork below.
3. **Abstention, NBC. Anthony Davis, case 401359917-6583-designation, game 2021-10-31, games_missed 0.** Abstention `zero_subject_items`, verified: Davis has 659 banked subject items in the snapshot pool, but ZERO in the 14-day window before the freeze (2021-10-31 21:30 ET); his banked coverage in the snapshot begins Dec 2021 (nearest item Dec 12, 2021). The window is genuinely empty, so fail-closed abstention is the correct output. Audit counts: candidates 820, subjects 0, mentions 0 considered.

## Defects and findings

1. **Decisions envelope defect (fixed in this PR).** See headline section. Downstream note: any other consumer built against the shipped client's imagined shape has the same bug; the sentinel path used its own construction and is unaffected.
2. **NBC puller `is_subject` type bug (NOT fixed here; lives in PR #241's puller; flagged for Luc).** Banked records compare source ids with unstable types (page `nbc_player_id` int 9526 vs `subject_nbc_id` str "9526" for Anthony Davis), so the banked flag reads False for every item of affected players. In the snapshot: **3,804 of 8,267 rows (46%)** have banked-flag vs name disagreement; name-based subjects 5,768 vs flag subjects 1,964. Before the loader's fix, Davis, Gordon, and Edwards showed 0 subject rows and 0 loaded cases. The loader resolves subject role as banked flag OR normalized-name match on `subject_player`, counts disagreements on the corpus (`subject_flag_name_disagreements` in the smoke summary), and has a regression test. Any other consumer of the banked flag will silently lose those players.
3. **Strata cluster rule vs date-granular stamps (loader-side, fixed during the build).** RotoWire stamps time-less items at 00:00 UTC, so >=3 same-day items formed false "identical minute" clusters: the first RotoWire smoke dropped 4,864 in-window items as strata (4,751 cluster keys). Fix: items stamped exactly at midnight UTC are exempt from cluster detection (a date-granular stamp makes no minute-level claim), regression-tested. Post-fix: 0 cluster keys, 0 strata drops; abstentions moved 260 -> 256 (only 4 cases had actually been strata-killed). The NBC graded corpus has true minute-level stamps, so Q4's cluster rule applies there at full strength.
4. **Case-frame provenance fork (decision needed; machinery is agnostic).** The recorded Arm S predictions export (2,287 rows) was built from a local reports mirror (9,153 files) that is a strict SUBSET of the completed GCS backfill (13,729 files; 0 local-only, 4,576 GCS-only). Against the complete tree (`case_frame_checks.json`): shared case_ids 2,211 of 2,287; games_missed / baseline / realized identical on all shared; **decision stamps differ on 215 of 1,811 both-stamped shared cases** (1,596 equal); test primary = **1,874** (rebuilt) vs 1,947 (export), because fuller reports upgrade some Q/P designation cases to Available before decision time; **the Q1 cohort reproduces EXACTLY at n=227**. The smoke used the rebuilt, self-consistent frame. At graded time someone (Luc/Argon call) must either (a) rebuild the frame and re-grade Arm S on the complete backfill, or (b) keep the export frame as registered with decision times as recorded. The Kawhi gap-set note in hand-check 2 is part of this same question: the 1,318-case team-calendar set and the Arm S frame are different populations, and the graded comparison is defined on the Arm S cohort.

## Exactly what remains between here and the graded run

1. **NBC corpus completion: 386/386 resolved players banked** (27 at this snapshot; the pull is running under the main program). The `--graded` gate checks this mechanically against the player map.
2. **Frame-provenance decision** (finding 4): rebuild + re-grade Arm S on the complete backfill, or keep the export frame. Blocks the graded comparison, not the machinery.
3. **grade_t log-loss prong tightening (graded-wiring work, deliberately not in this PR):** the shipped `grade_t.py` encodes only "beat base rate" for log-loss. Q1 requires >=0.010 nats improvement over the dev base-rate with a date-clustered paired test at p<0.05. The bars are encoded in `arm_t_config.py` (GRADED_BARS) and printed by the runner's gate output; the grader wiring lands with the graded-run step.
4. **Merge order:** #242 first, then #243 (or retarget #243 to main after #242 lands). Luc's call.
5. **Luc's go** on the graded run itself, which then runs: fit 2021-22 to 2023-24, judge pooled 2024-25 + 2025-26, Q1 bars as encoded.

## Artifact map

- Smoke artifacts: `~/workspace/arm-t-smoke-data/smoke-rotowire/`, `smoke-nbc/` (pre-fix live attempt + probe), `smoke-nbc-live/` (post-fix, canonical NBC numbers + classify results); each holds `case_prose_audit.csv`, `prose_inputs.jsonl`, `smoke_summary.json`.
- Hand-checks: `~/workspace/arm-t-smoke-data/hand_checks.json` + `extract_hand_checks.py`.
- Frame: `~/workspace/arm-t-smoke-data/case_frame.parquet`, `case_frame_checks.json`, `build_case_frame.py`; corpora under `~/workspace/arm-t-smoke-data/{nbc,rotowire}/`; reports mirror `~/workspace/arm-t-smoke-data/reports_gcs/` (13,729 files).
- Code: PR #243; local worktree `~/workspace/mlb-betting-arm-t-loader` @ `0704608`.
